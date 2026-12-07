"""Analisa as notas da avaliação humana da E6 (protocolo §9).

Uso: python scripts/analisar_avaliacao_humana.py

1. Lê as planilhas preenchidas (resultados/avaliacao-humana/avaliacao_<avaliador>.xlsx) e
   falha se faltar alguma nota.
2. Confere o SHA-256 da chave (.cache/avaliacao-humana/chave.csv) com o manifesto e só então
   copia a chave para resultados/avaliacao-humana/chave.csv (abertura do cegamento).
3. Calcula a concordância: kappa de Cohen ponderado quadrático por tarefa e critério
   (kappa simples na fidelidade do QA).
4. Junta notas e modelos: média dos avaliadores por critério, rubrica média (1 a 5) e
   normalizada para [0, 1] como (nota - 1) / 4, e taxa de fidelidade no QA.

Saídas:
  resultados/avaliacao-humana/chave.csv
  resultados/avaliacao-humana/notas_long.csv                  uma linha por resposta, avaliador e critério
  resultados/tabelas/e6_avaliacao_humana.csv / .md           médias por modelo e configuração
  resultados/tabelas/e6_concordancia.csv / .md               kappa por tarefa e critério
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pandas as pd
import yaml
from openpyxl import load_workbook
from sklearn.metrics import cohen_kappa_score

RAIZ = Path(__file__).resolve().parents[1]
AV = RAIZ / "resultados" / "avaliacao-humana"
TAB = RAIZ / "resultados" / "tabelas"
CFG = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
AH = CFG["avaliacao_humana"]
ABAS = {"Resumo": "resumo_tecnico", "Texto formal": "texto_formal"}


def ler_notas(avaliador: str) -> tuple[pd.DataFrame, list[str]]:
    wb = load_workbook(AV / f"avaliacao_{avaliador}.xlsx", data_only=True)
    linhas, faltando = [], []
    crit = AH["criterios"]
    for aba, tarefa in ABAS.items():
        ws = wb[aba]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row[0]:
                continue
            for k, c in enumerate(crit):
                v = row[4 + k]
                if v is None or str(v).strip() == "":
                    faltando.append(f"{avaliador} / {aba} / {row[0]} / {c}")
                    continue
                v = int(v)
                if not AH["escala"][0] <= v <= AH["escala"][1]:
                    faltando.append(f"{avaliador} / {aba} / {row[0]} / {c}: valor {v} fora da escala")
                    continue
                linhas.append({"avaliador": avaliador, "id_cego": row[0], "tarefa": tarefa, "criterio": c, "nota": v})
    ws = wb["QA fidelidade"]
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        v = row[5]
        if v is None or str(v).strip() == "" or int(v) not in (0, 1):
            faltando.append(f"{avaliador} / QA fidelidade / {row[0]}")
            continue
        linhas.append({"avaliador": avaliador, "id_cego": row[0], "tarefa": "qa_factual",
                       "criterio": "fidelidade", "nota": int(v)})
    return pd.DataFrame(linhas), faltando


def abrir_chave() -> pd.DataFrame:
    manifesto = json.loads((AV / "manifesto.json").read_text(encoding="utf-8"))
    origem = RAIZ / ".cache" / "avaliacao-humana" / "chave.csv"
    destino = AV / "chave.csv"
    arq = origem if origem.exists() else destino
    if not arq.exists():
        sys.exit("ERRO: chave não encontrada em .cache/avaliacao-humana/ nem em resultados/avaliacao-humana/")
    # O hash do manifesto foi calculado no Windows (CRLF). Clones em Linux ou com outra configuração
    # do Git recebem o mesmo conteúdo com LF; as duas formas são aceitas, qualquer outra mudança não.
    bruto = arq.read_bytes()
    lf = bruto.replace(b"\r\n", b"\n")
    variantes = {hashlib.sha256(v).hexdigest() for v in (bruto, lf, lf.replace(b"\n", b"\r\n"))}
    if manifesto["chave_sha256"] not in variantes:
        sys.exit("ERRO: o SHA-256 da chave não confere com o manifesto (a chave foi alterada)")
    if arq != destino:
        shutil.copyfile(arq, destino)
    return pd.read_csv(destino)


def concordancia(notas: pd.DataFrame) -> pd.DataFrame:
    a, b = AH["avaliadores"][:2]
    linhas = []
    for (tarefa, crit), g in notas.groupby(["tarefa", "criterio"]):
        p = g.pivot_table(index="id_cego", columns="avaliador", values="nota").dropna()
        pesos = None if crit == "fidelidade" else "quadratic"
        rotulos = [0, 1] if crit == "fidelidade" else list(range(AH["escala"][0], AH["escala"][1] + 1))
        k = cohen_kappa_score(p[a], p[b], weights=pesos, labels=rotulos)
        linhas.append({"tarefa": tarefa, "criterio": crit, "kappa": round(float(k), 3),
                       "tipo": "simples" if pesos is None else "ponderado quadrático",
                       "concordancia_exata": round(float((p[a] == p[b]).mean()), 3),
                       "n_respostas": len(p), "atinge_meta": bool(k >= AH["meta_kappa"])})
    return pd.DataFrame(linhas)


def resumo(notas: pd.DataFrame, chave: pd.DataFrame) -> pd.DataFrame:
    d = notas.merge(chave, on=["id_cego", "tarefa"])
    media = d.groupby(["tarefa", "modelo", "cenario", "id_item", "criterio"]).nota.mean().reset_index()
    linhas = []
    for (tarefa, modelo, cenario), g in media.groupby(["tarefa", "modelo", "cenario"]):
        linha = {"tarefa": tarefa, "modelo": modelo, "cenario": cenario, "n_itens": g.id_item.nunique()}
        if tarefa == "qa_factual":
            linha["fidelidade"] = round(g.nota.mean(), 3)
        else:
            for c in AH["criterios"]:
                linha[c] = round(g[g.criterio == c].nota.mean(), 2)
            por_item = g.groupby("id_item").nota.mean()
            linha["rubrica_media"] = round(por_item.mean(), 2)
            linha["rubrica_norm"] = round((por_item.mean() - 1) / 4, 3)
            linha["rubrica_norm_dp_itens"] = round(((por_item - 1) / 4).std(ddof=1), 3)
        linhas.append(linha)
    return pd.DataFrame(linhas)


def salvar(df: pd.DataFrame, nome: str) -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    df.to_csv(TAB / f"{nome}.csv", index=False)
    (TAB / f"{nome}.md").write_text(df.to_markdown(index=False) + "\n", encoding="utf-8")


def main() -> None:
    partes, faltando = [], []
    for av in AH["avaliadores"]:
        df, f = ler_notas(av)
        partes.append(df)
        faltando += f
    if faltando:
        sys.exit(f"ERRO: {len(faltando)} nota(s) faltando ou inválida(s):\n  " + "\n  ".join(faltando[:30]))
    notas = pd.concat(partes, ignore_index=True)
    chave = abrir_chave()
    notas.to_csv(AV / "notas_long.csv", index=False)
    conc = concordancia(notas)
    salvar(conc, "e6_concordancia")
    salvar(resumo(notas, chave), "e6_avaliacao_humana")
    print(conc.to_string(index=False))
    abaixo = conc[~conc.atinge_meta]
    if len(abaixo):
        print(f"\natenção: {len(abaixo)} critério(s) abaixo da meta de kappa {AH['meta_kappa']} (reportar como limitação)")
    print("tabelas em resultados/tabelas/e6_avaliacao_humana.* e e6_concordancia.*")


if __name__ == "__main__":
    main()
