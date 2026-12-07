"""Prepara a avaliação humana cega da E6 (protocolo §9).

Uso: python scripts/preparar_avaliacao_humana.py

O que entra (configs/experimento-base.yaml -> avaliacao_humana):
- resumo_tecnico e texto_formal: os 12 itens de teste de cada tarefa, na melhor configuração
  de cada modelo (o cenário com maior Q automático médio), saída da seed 13. 3 modelos x 12
  itens = 36 respostas por tarefa, avaliadas com a rubrica de 4 critérios (1 a 5).
- qa_factual: os 12 itens de teste, na melhor configuração de cada modelo: 36 respostas,
  avaliadas só quanto à fidelidade (0/1: a resposta é sustentada pela fonte).
- calibração: 5 itens de dados/splits/treino.csv (fora do teste), para os avaliadores
  alinharem o uso da escala antes de começar. Não entram na análise.

Cegamento:
- cada resposta recebe um id aleatório (seed 47); a planilha não mostra modelo nem cenário;
- cada avaliador recebe as respostas em ordem diferente;
- a chave id -> modelo/cenário vai para .cache/avaliacao-humana/chave.csv (fora do Git) e só
  o SHA-256 dela é versionado. scripts/analisar_avaliacao_humana.py confere o hash, copia a
  chave para resultados/ e só então junta notas e modelos.

Saídas:
  resultados/avaliacao-humana/avaliacao_<avaliador>.xlsx   planilha para cada avaliador
  resultados/avaliacao-humana/manifesto.json               configurações escolhidas, contagens, hash da chave
  .cache/avaliacao-humana/chave.csv                        chave (fora do Git até o fim da avaliação)
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from src import metricas  # noqa: E402

SAIDA = RAIZ / "resultados" / "avaliacao-humana"
CACHE = RAIZ / ".cache" / "avaliacao-humana"
CFG = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
AH = CFG["avaliacao_humana"]
NOMES_CRITERIOS = {"correcao_juridica": "Correção jurídica", "completude": "Completude",
                   "clareza": "Clareza", "registro_formal": "Adequação ao registro formal"}

FONTE = Font(name="Arial", size=10)
NEGRITO = Font(name="Arial", size=10, bold=True)
TITULO = Font(name="Arial", size=13, bold=True)
CAB = PatternFill("solid", fgColor="D9E1F2")
ENTRADA = PatternFill("solid", fgColor="FFFF00")
QUEBRA = Alignment(wrap_text=True, vertical="top")
FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(left=FINA, right=FINA, top=FINA, bottom=FINA)


# ---------- Dados ----------
def ler_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def melhores_configuracoes(runs: list[dict]) -> dict[tuple[str, str], str]:
    q = defaultdict(list)
    for r in runs:
        if r["status"] == "ok":
            q[(r["modelo"], r["tarefa"], r["cenario"])].append(float(r["qualidade"]))
    melhor = {}
    for (m, t) in {(m, t) for m, t, _ in q}:
        cands = {c: statistics.mean(v) for (mm, tt, c), v in q.items() if mm == m and tt == t}
        melhor[(m, t)] = max(sorted(cands), key=lambda c: cands[c])
    return melhor


def saidas(runs: list[dict], modelo: str, tarefa: str, cenario: str, seed: int) -> list[dict]:
    r = next(r for r in runs if (r["modelo"], r["tarefa"], r["cenario"], int(r["seed"])) ==
             (modelo, tarefa, cenario, seed) and r["status"] == "ok")
    arq = RAIZ / "logs" / "execucao" / f"{r['run_id']}.jsonl"
    return [json.loads(l) for l in arq.read_text(encoding="utf-8").splitlines()]


def resposta_legivel(tarefa: str, saida: str) -> str:
    """O que o avaliador lê: o parecer (com metadados) ou o texto. JSON inválido vai como veio."""
    if tarefa == "resumo_tecnico":
        return saida.strip()
    obj = metricas.extrair_json(saida)
    if obj is None:
        return "[saída fora do formato pedido, mostrada como veio]\n" + saida.strip()
    if tarefa == "qa_factual":
        return f"{obj.get('resposta', '')}\nFonte citada: {obj.get('fonte', '')}"
    kws = obj.get("palavras_chave", "")
    kws = ", ".join(map(str, kws)) if isinstance(kws, list) else str(kws)
    return (f"{obj.get('parecer', '')}\n\nTema: {obj.get('tema', '')} | Urgência: {obj.get('urgencia', '')}"
            f" | Palavras-chave: {kws}")


# ---------- Planilha ----------
def cabecalho(ws, colunas: list[tuple[str, int]]) -> None:
    for j, (nome, larg) in enumerate(colunas, 1):
        c = ws.cell(row=1, column=j, value=nome)
        c.font, c.fill, c.alignment, c.border = NEGRITO, CAB, QUEBRA, BORDA
        ws.column_dimensions[c.column_letter].width = larg
    ws.freeze_panes = "B2"


def aba_rubrica(wb: Workbook, titulo: str, itens: list[dict]) -> None:
    ws = wb.create_sheet(titulo)
    crit = AH["criterios"]
    cols = [("id", 8), ("Texto de entrada", 55), ("Referência (gabarito)", 45), ("Resposta avaliada", 60)]
    cols += [(NOMES_CRITERIOS[c] + " (1–5)", 13) for c in crit] + [("Comentário (opcional)", 30)]
    cabecalho(ws, cols)
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True,
                        showErrorMessage=True, errorTitle="Nota inválida", error="Use um número inteiro de 1 a 5.")
    ws.add_data_validation(dv)
    for i, it in enumerate(itens, 2):
        for j, v in enumerate([it["id_cego"], it["entrada"], it["referencia"], it["resposta"]], 1):
            c = ws.cell(row=i, column=j, value=v)
            c.font, c.alignment, c.border = FONTE, QUEBRA, BORDA
        for j in range(5, 5 + len(crit) + 1):
            c = ws.cell(row=i, column=j)
            c.font, c.alignment, c.border = FONTE, Alignment(horizontal="center", vertical="top", wrap_text=True), BORDA
            if j < 5 + len(crit):
                c.fill = ENTRADA
                dv.add(c)
        ws.row_dimensions[i].height = 220


def aba_fidelidade(wb: Workbook, itens: list[dict]) -> None:
    ws = wb.create_sheet("QA fidelidade")
    cabecalho(ws, [("id", 8), ("Pergunta", 40), ("Resposta de referência", 35), ("Artigo-fonte", 60),
                   ("Resposta avaliada", 45), ("Fiel à fonte? (1 = sim, 0 = não)", 14), ("Comentário (opcional)", 30)])
    dv = DataValidation(type="whole", operator="between", formula1="0", formula2="1", allow_blank=True,
                        showErrorMessage=True, errorTitle="Valor inválido", error="Use 1 (fiel) ou 0 (não fiel).")
    ws.add_data_validation(dv)
    for i, it in enumerate(itens, 2):
        for j, v in enumerate([it["id_cego"], it["entrada"], it["referencia"], it["fonte_texto"], it["resposta"]], 1):
            c = ws.cell(row=i, column=j, value=v)
            c.font, c.alignment, c.border = FONTE, QUEBRA, BORDA
        for j in (6, 7):
            c = ws.cell(row=i, column=j)
            c.font, c.alignment, c.border = FONTE, Alignment(horizontal="center", vertical="top", wrap_text=True), BORDA
        ws.cell(row=i, column=6).fill = ENTRADA
        dv.add(ws.cell(row=i, column=6))
        ws.row_dimensions[i].height = 150


def aba_instrucoes(wb: Workbook, avaliador: str, n: dict[str, int]) -> None:
    ws = wb.active
    ws.title = "Instruções"
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 95
    linhas = [
        ("Avaliação humana cega — E6", None, TITULO),
        ("Avaliador", avaliador, None),
        ("O que fazer", "Preencha só as células amarelas. Não converse com o outro avaliador sobre as notas até "
                        "os dois terminarem (a concordância entre vocês é medida). Não tente descobrir qual modelo "
                        "gerou cada resposta.", None),
        ("Ordem", "1) Calibração (5 itens, fora do teste): dê as notas, depois compare com o outro avaliador e "
                  "combinem como usar a escala. 2) Resumo. 3) Texto formal. 4) QA fidelidade.", None),
        ("Rubrica", "Use as âncoras de resultados/avaliacao-humana/rubrica.md (resumo abaixo).", None),
        ("Correção jurídica", "O que a resposta afirma está de acordo com o artigo de lei? 5 = tudo correto; "
                              "3 = um erro de detalhe; 1 = erro que levaria a uma decisão errada.", None),
        ("Completude", "Cobre os pontos essenciais (prazos, percentuais, quem pode o quê, a resposta à consulta)? "
                       "5 = nada essencial faltando; 1 = falta o principal.", None),
        ("Clareza", "Um gestor entende de primeira? 5 = claro e direto; 1 = confuso ou contraditório.", None),
        ("Adequação ao registro formal", "Linguagem institucional, sem gírias nem invenções de formato. "
                                         "5 = pronto para enviar; 1 = inadequado.", None),
        ("QA fidelidade", "1 se tudo o que a resposta afirma é sustentado pelo artigo-fonte (ou se, sem fonte, ela "
                          "diz corretamente que não consta / corrige a premissa falsa); 0 se inventa algo.", None),
        ("Saída fora do formato", "Se a resposta veio quebrada, avalie o conteúdo que dá para ler; o formato já é "
                                  "medido à parte.", None),
        ("Exemplo de linha preenchida", "Correção jurídica 4 · Completude 3 · Clareza 5 · Registro formal 4 · "
                                        "Comentário: 'omite o prazo de 90 dias'", None),
        ("Progresso", None, None),
    ]
    for i, (a, b, fonte) in enumerate(linhas, 1):
        ws.cell(row=i, column=1, value=a).font = fonte or NEGRITO
        if b is not None:
            c = ws.cell(row=i, column=2, value=b)
            c.font, c.alignment = FONTE, QUEBRA
    i = len(linhas) + 1
    k = len(AH["criterios"])
    for aba, nitens, ncols, col_fim in (("Calibração", n["calibracao"], k, chr(ord("E") + k - 1)),
                                        ("Resumo", n["resumo_tecnico"], k, chr(ord("E") + k - 1)),
                                        ("Texto formal", n["texto_formal"], k, chr(ord("E") + k - 1)),
                                        ("QA fidelidade", n["qa_factual"], 1, "F")):
        col_ini = "F" if aba == "QA fidelidade" else "E"
        ws.cell(row=i, column=1, value=f"  {aba}").font = FONTE
        c = ws.cell(row=i, column=2, value=f"=COUNT('{aba}'!{col_ini}2:{col_fim}{nitens + 1})&\" de {nitens * ncols} "
                                          f"notas preenchidas\"")
        c.font = FONTE
        i += 1


def montar_planilha(avaliador: str, calibracao: list[dict], grupos: dict[str, list[dict]]) -> Path:
    rng = random.Random(f"{AH['seed_embaralhamento']}-{avaliador}")
    wb = Workbook()
    aba_instrucoes(wb, avaliador, {"calibracao": len(calibracao), **{t: len(v) for t, v in grupos.items()}})
    aba_rubrica(wb, "Calibração", calibracao)
    for tarefa, titulo in (("resumo_tecnico", "Resumo"), ("texto_formal", "Texto formal")):
        itens = grupos[tarefa][:]
        rng.shuffle(itens)
        aba_rubrica(wb, titulo, itens)
    itens = grupos["qa_factual"][:]
    rng.shuffle(itens)
    aba_fidelidade(wb, itens)
    destino = SAIDA / f"avaliacao_{avaliador}.xlsx"
    wb.save(destino)
    return destino


# ---------- Principal ----------
def main() -> None:
    runs = ler_csv(RAIZ / "experiments" / "runs.csv")
    teste = {r["id"]: r for r in ler_csv(RAIZ / "dados" / "splits" / "teste.csv")}
    artigos = {r["id"]: r["texto"] for r in ler_csv(RAIZ / "dados" / "processado" / "artigos.csv")}
    melhor = melhores_configuracoes(runs)
    modelos = sorted({m for m, _ in melhor})
    rng = random.Random(AH["seed_embaralhamento"])

    grupos: dict[str, list[dict]] = {}
    chave = []
    for tarefa in AH["tarefas"] + ["qa_factual"]:
        itens = []
        for m in modelos:
            cen = melhor[(m, tarefa)]
            for d in saidas(runs, m, tarefa, cen, AH["seed_saida"]):
                item = teste[d["id"]]
                ref = item["ouro"]
                if tarefa == "texto_formal":
                    oj = json.loads(item["ouro_json"])
                    ref += f"\n\nBase legal esperada: {oj['base_legal']} | Tema: {oj['tema']} | Urgência: {oj['urgencia']}"
                    if item["fonte"] in artigos:
                        ref += f"\n\nTexto do artigo ({item['fonte']}):\n{artigos[item['fonte']]}"
                itens.append({"modelo": m, "cenario": cen, "tarefa": tarefa, "id_item": d["id"],
                              "entrada": item["entrada"], "referencia": ref,
                              "resposta": resposta_legivel(tarefa, d["saida"]),
                              "fonte_texto": artigos.get(item["fonte"], "(sem fonte: pergunta fora do corpus "
                                                                        "ou com premissa falsa)")})
        grupos[tarefa] = itens

    # ids cegos únicos para todas as respostas, sorteados de uma vez
    todos = [it for t in grupos for it in grupos[t]]
    ids = rng.sample(range(100, 1000), len(todos))
    for it, n in zip(todos, ids):
        it["id_cego"] = f"R{n}"
        chave.append({k: it[k] for k in ("id_cego", "tarefa", "id_item", "modelo", "cenario")})

    treino = ler_csv(RAIZ / "dados" / "splits" / "treino.csv")
    cal = []
    for tarefa, n in (("resumo_tecnico", 3), ("texto_formal", 2)):
        for r in [r for r in treino if r["tarefa"] == tarefa][:n]:
            ref = r["ouro"] if tarefa == "resumo_tecnico" else json.loads(r["ouro_json"])["base_legal"]
            cal.append({"id_cego": f"C{len(cal) + 1}", "entrada": r["entrada"],
                        "referencia": "(calibração: compare com o próprio texto de entrada)" if tarefa ==
                        "resumo_tecnico" else f"Base legal esperada: {ref}", "resposta": r["ouro"]})

    SAIDA.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    arq_chave = CACHE / "chave.csv"
    with arq_chave.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(chave[0]))
        w.writeheader()
        w.writerows(sorted(chave, key=lambda c: c["id_cego"]))
    sha = hashlib.sha256(arq_chave.read_bytes()).hexdigest()

    planilhas = [montar_planilha(a, cal, grupos).name for a in AH["avaliadores"]]
    manifesto = {
        "configuracao_escolhida": {f"{m}|{t}": melhor[(m, t)] for m in modelos
                                   for t in AH["tarefas"] + ["qa_factual"]},
        "criterio_escolha": "cenário com maior Q automático médio nas 3 seeds (runs.csv)",
        "seed_saida": AH["seed_saida"], "seed_embaralhamento": AH["seed_embaralhamento"],
        "respostas": {t: len(v) for t, v in grupos.items()}, "itens_calibracao": len(cal),
        "avaliadores": AH["avaliadores"], "planilhas": planilhas,
        "chave": ".cache/avaliacao-humana/chave.csv (fora do Git até a análise)", "chave_sha256": sha,
    }
    (SAIDA / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifesto["respostas"]), f"+ {len(cal)} de calibração")
    print("planilhas:", ", ".join(f"resultados/avaliacao-humana/{p}" for p in planilhas))
    print(f"chave em .cache/avaliacao-humana/chave.csv (sha256 {sha[:16]}...)")


if __name__ == "__main__":
    main()
