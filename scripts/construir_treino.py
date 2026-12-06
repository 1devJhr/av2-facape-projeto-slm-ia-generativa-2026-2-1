"""Gera dados/splits/treino.csv para o LoRA (E6) por destilação do baseline.

Uso:
    python scripts/construir_treino.py                 # gera e valida (≈ 15–30 min com o 7B)
    python scripts/construir_treino.py --fumaca 2      # 2 itens por tarefa, saída em .cache/treino/fumaca/

Método (registrado no diário):
- Pool: artigos de dados/processado/artigos.csv que NÃO são fonte de nenhum item de teste
  ou validação, com pelo menos `min_palavras_artigo` palavras, sem sobreposição de 8-gramas
  acima de 20% com entradas e ouros do teste ou da validação, e, na Lei 11.196, só o
  Capítulo III (arts. 17 a 26, incentivos à inovação); os demais capítulos fogem do domínio.
- Amostragem: `itens_por_tarefa` artigos por tarefa, alternando entre os atos (seed fixa).
- Professor: Qwen2.5-7B (baseline), servido localmente pelo mesmo llama.cpp.
  · resumo_tecnico e classificacao_tematica: o próprio prompt da tarefa, com os 3 exemplos
    few-shot da validação; a saída do professor vira o ouro.
  · qa_factual e texto_formal: prompts de geração em prompts/treino/ criam a pergunta
    (ou a consulta) e a resposta (ou o parecer) a partir do artigo.
- Filtros de qualidade: schema válido, tamanhos e campos dentro do pedido, sem entrada
  repetida dentro do treino; itens que falham são descartados e o próximo artigo da fila entra no lugar.
- Anti-vazamento (falha se violado): nenhuma fonte de teste/validação, nenhuma entrada
  idêntica e no máximo 20% de 8-gramas compartilhados com qualquer entrada ou ouro deles.

Saídas:
  dados/splits/treino.csv            mesmas colunas de teste.csv (split = estrato = "treino")
  dados/splits/treino_chat.jsonl     pares system/user/assistant no formato da inferência
                                     (prompt zero-shot v1 + resposta no formato da tarefa)
  dados/splits/treino_manifesto.json contagens, professor, seed e energia da geração

As saídas do professor ficam em .cache/treino/ (fora do Git): a geração é retomável.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

import yaml
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
import construir_splits as cs  # noqa: E402
from src import metricas  # noqa: E402
from src.inferencia import (SIGLA_PARA_LEI, ServidorLlama, carregar_prompt, cliente, gerar,  # noqa: E402
                            montar_mensagens, resposta_exemplo)

SPLITS = RAIZ / "dados" / "splits"
CACHE = RAIZ / ".cache" / "treino"
PREFIXO = {"qa_factual": "qa", "resumo_tecnico": "rs", "classificacao_tematica": "cl", "texto_formal": "tf"}


# ---------- Pool e amostragem ----------
def numero(artigo: str) -> int:
    return int(re.match(r"\d+", artigo).group())


def referencia(a: dict) -> str:
    return f"{SIGLA_PARA_LEI[a['sigla']]}, art. {a['artigo']}"


def montar_pool(artigos: list[dict], avaliacao: list[dict], min_palavras: int) -> tuple[list[dict], Counter]:
    usadas = {r["fonte"] for r in avaliacao}
    ng_aval = [cs.ngramas(r["entrada"]) | cs.ngramas(r["ouro"]) for r in avaliacao]
    pool, descartes = [], Counter()
    for a in artigos:
        texto = a["texto"][: cs.MAX_CHARS_ENTRADA]
        if a["id"] in usadas:
            descartes["fonte do teste/validação"] += 1
        elif a["sigla"] == "L11196" and not 17 <= numero(a["artigo"]) <= 26:
            descartes["Lei 11.196 fora do Cap. III"] += 1
        elif len(a["texto"].split()) < min_palavras:
            descartes[f"curto (< {min_palavras} palavras)"] += 1
        elif any(sobrepoe(cs.ngramas(texto), x) for x in ng_aval):
            descartes["8-gramas > 20% com teste/validação"] += 1
        else:
            pool.append({**a, "texto": texto})
    return pool, descartes


def sobrepoe(a: set, b: set) -> bool:
    return bool(a and b) and len(a & b) / min(len(a), len(b)) > cs.LIMIAR_NGRAMA


def fila(pool: list[dict], tarefa: str, seed: int) -> list[dict]:
    """Ordem de visita dos artigos para uma tarefa: embaralha dentro de cada ato e
    alterna entre os atos, para o treino não ficar dominado pela Lei 9.279."""
    rng = random.Random(f"{seed}-{tarefa}")
    por_ato: dict[str, list[dict]] = {}
    for a in pool:
        por_ato.setdefault(a["sigla"], []).append(a)
    for lista in por_ato.values():
        rng.shuffle(lista)
    ordem, atos = [], sorted(por_ato)
    while any(por_ato.values()):
        for s in atos:
            if por_ato[s]:
                ordem.append(por_ato[s].pop())
    return ordem


# ---------- Professor ----------
def mensagens_geracao(versao_prompt: str, artigo: dict) -> list[dict]:
    system, user = carregar_prompt(versao_prompt.rsplit("_v", 1)[0], "v" + versao_prompt.rsplit("_v", 1)[1])
    ref = referencia(artigo)
    return [{"role": "system", "content": system.replace("{referencia}", ref)},
            {"role": "user", "content": user.replace("{referencia}", ref).replace("{entrada}", artigo["texto"])}]


def item_do_professor(tarefa: str, artigo: dict, saida: str) -> tuple[dict | None, str]:
    """Converte a saída do professor num item de treino; devolve (item, motivo do descarte)."""
    if tarefa == "resumo_tecnico":
        _, ok, obj = metricas.validar_formato(tarefa, saida)
        n = len(obj["resumo"].split()) if obj else 0
        if not ok or n < 20:
            return None, "resumo fora do tamanho"
        return {"entrada": artigo["texto"], "ouro": obj["resumo"], "ouro_json": {}}, ""
    if tarefa == "classificacao_tematica":
        _, ok, obj = metricas.validar_formato(tarefa, saida)
        if not ok:
            return None, "schema inválido"
        if obj["confianca"] < 0.7:
            return None, "confiança < 0,7"
        return {"entrada": artigo["texto"], "ouro": obj["classe"], "ouro_json": {}}, ""
    obj = metricas.extrair_json(saida)
    if obj is None:
        return None, "JSON inválido"
    if tarefa == "qa_factual":
        p, r = str(obj.get("pergunta", "")).strip(), str(obj.get("resposta", "")).strip()
        if not p.endswith("?") or not r or len(r.split()) > 30:
            return None, "pergunta/resposta fora do pedido"
        return {"entrada": p, "ouro": r, "ouro_json": {}}, ""
    if tarefa == "texto_formal":
        c, par = str(obj.get("consulta", "")).strip(), str(obj.get("parecer", "")).strip()
        kws = obj.get("palavras_chave")
        if (not c or not 40 <= len(par.split()) <= 180 or obj.get("tema") not in metricas.CLASSES
                or obj.get("urgencia") not in ("alta", "media", "baixa")
                or not isinstance(kws, list) or not 3 <= len(kws) <= 5):
            return None, "campos fora do pedido"
        if f"art. {artigo['artigo']}".lower() not in par.lower():
            return None, "parecer não cita o artigo"
        return {"entrada": c, "ouro": par, "ouro_json": {
            "tema": obj["tema"], "urgencia": obj["urgencia"], "palavras_chave": [str(k) for k in kws],
            "base_legal": referencia(artigo)}}, ""
    raise ValueError(tarefa)


def ler_cache(arq: Path) -> dict[str, dict]:
    if not arq.exists():
        return {}
    return {d["chave"]: d for d in map(json.loads, arq.read_text(encoding="utf-8").splitlines())}


# ---------- Validação ----------
def validar(linhas: list[dict], avaliacao: list[dict], n_por_tarefa: int) -> None:
    erros = []
    usadas = {r["fonte"] for r in avaliacao}
    hashes = {r["hash_entrada"] for r in avaliacao}
    ng_aval = [(r["id"], cs.ngramas(r["entrada"]) | cs.ngramas(r["ouro"])) for r in avaliacao]
    for l in linhas:
        if l["fonte"] in usadas:
            erros.append(f"{l['id']}: fonte {l['fonte']} está no teste/validação")
        if l["hash_entrada"] in hashes:
            erros.append(f"{l['id']}: entrada idêntica a um item de teste/validação")
        g = cs.ngramas(l["entrada"]) | cs.ngramas(l["ouro"])
        for id_av, x in ng_aval:
            if sobrepoe(g, x):
                erros.append(f"{l['id']}: 8-gramas > 20% com {id_av}")
    for tarefa, n in Counter(l["tarefa"] for l in linhas).items():
        if n != n_por_tarefa:
            erros.append(f"{tarefa}: {n} itens (esperado {n_por_tarefa}); pool esgotado?")
    if erros:
        sys.exit("ERRO:\n  " + "\n  ".join(erros))


# ---------- Principal ----------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fumaca", type=int, help="gera só N itens por tarefa, em .cache/treino/fumaca/")
    args = ap.parse_args()

    load_dotenv(RAIZ / ".env")
    logging.getLogger("codecarbon").setLevel(logging.ERROR)
    cfg = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
    cfg_mod = yaml.safe_load((RAIZ / "configs" / "modelos.yaml").read_text(encoding="utf-8"))
    ct = cfg["cenarios"]["lora"]["treino"]
    n_tarefa = args.fumaca or ct["itens_por_tarefa"]
    destino = CACHE / "fumaca" if args.fumaca else SPLITS
    destino.mkdir(parents=True, exist_ok=True)

    with (RAIZ / "dados" / "processado" / "artigos.csv").open(encoding="utf-8") as f:
        artigos = list(csv.DictReader(f))
    avaliacao = []
    for split in ("teste", "validacao"):
        with (SPLITS / f"{split}.csv").open(encoding="utf-8") as f:
            avaliacao += list(csv.DictReader(f))
    val = {r["id"]: r for r in avaliacao if r["split"] == "validacao"}
    pool, descartes_pool = montar_pool(artigos, avaliacao, ct["min_palavras_artigo"])
    print(f"pool: {len(pool)} de {len(artigos)} artigos; fora: {dict(descartes_pool)}")

    professor = next(m for m in cfg_mod["modelos"] if m["id"] == ct["professor"])
    CACHE.mkdir(parents=True, exist_ok=True)
    arq_cache = CACHE / "professor.jsonl"
    cache = ler_cache(arq_cache)
    tarefas = [t["id"] for t in cfg["tarefas"]]
    aceitos: dict[str, list[dict]] = {t: [] for t in tarefas}
    descartes: Counter = Counter()

    def processar(cli, tarefa: str, artigo: dict) -> None:
        versao = ct["prompts"][tarefa]
        chave = f"{tarefa}|{artigo['id']}|{versao}|s{ct['seed']}"
        if chave not in cache:
            if cli is None:
                return
            if versao == "few_shot":
                exemplos = [val[i] for i in cfg["cenarios"]["few_shot"]["exemplos"][tarefa]]
                msgs = montar_mensagens(tarefa, artigo["texto"], exemplos, "v1")
            else:
                msgs = mensagens_geracao(versao, artigo)
            r = gerar(cli, msgs, ct["seed"], cfg["geracao"])
            cache[chave] = {"chave": chave, "saida": r.texto, "n_out": r.n_out}
            with arq_cache.open("a", encoding="utf-8") as f:
                f.write(json.dumps(cache[chave], ensure_ascii=False) + "\n")
        item, motivo = item_do_professor(tarefa, artigo, cache[chave]["saida"])
        if item is not None and any(x["entrada"] == item["entrada"] for x in aceitos[tarefa]):
            item, motivo = None, "entrada repetida no treino"
        if item is None:
            descartes[f"{tarefa}: {motivo}"] += 1
        else:
            aceitos[tarefa].append({**item, "fonte": artigo["id"]})

    filas = {t: fila(pool, t, ct["seed"]) for t in tarefas}
    t0, energia_wh = time.time(), 0.0
    falta = any(f"{t}|{a['id']}|{ct['prompts'][t]}|s{ct['seed']}" not in cache
                for t in tarefas for a in filas[t][:n_tarefa])
    if falta:
        from codecarbon import OfflineEmissionsTracker
        caminho = str(Path(os.environ["LABIA_DIR_MODELOS"]) / professor["arquivo"])
        log = (RAIZ / "logs" / "fumaca" / "execucao" / f"servidor-treino-{professor['id']}.log")
        tracker = OfflineEmissionsTracker(country_iso_code=cfg["eficiencia"]["energia"]["pais"],
                                          save_to_file=False, log_level="error", tracking_mode="machine")
        with ServidorLlama(os.environ["LABIA_DIR_LLAMA"], caminho, cfg_mod["llama_cpp"], log):
            cli = cliente()
            tracker.start()
            try:
                for tarefa in tarefas:
                    for artigo in filas[tarefa]:
                        if len(aceitos[tarefa]) >= n_tarefa:
                            break
                        processar(cli, tarefa, artigo)
                    print(f"{tarefa:24s} {len(aceitos[tarefa])}/{n_tarefa} aceitos", flush=True)
            finally:
                tracker.stop()
        energia_wh = float(tracker.final_emissions_data.energy_consumed) * 1000
    else:
        for tarefa in tarefas:
            for artigo in filas[tarefa]:
                if len(aceitos[tarefa]) >= n_tarefa:
                    break
                processar(None, tarefa, artigo)
            print(f"{tarefa:24s} {len(aceitos[tarefa])}/{n_tarefa} aceitos (do cache)", flush=True)

    linhas = []
    for tarefa in tarefas:
        for n, it in enumerate(aceitos[tarefa][:n_tarefa], 1):
            linhas.append({
                "id": f"tr-{PREFIXO[tarefa]}{n:03d}", "split": "treino", "tarefa": tarefa, "estrato": "treino",
                "fonte": it["fonte"], "entrada": it["entrada"], "ouro": it["ouro"],
                "ouro_json": json.dumps(it["ouro_json"], ensure_ascii=False),
                "hash_entrada": hashlib.sha256(it["entrada"].encode("utf-8")).hexdigest()[:16],
            })
    validar(linhas, avaliacao, n_tarefa)

    with (destino / "treino.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cs.CAMPOS)
        w.writeheader()
        w.writerows(linhas)
    with (destino / "treino_chat.jsonl").open("w", encoding="utf-8") as f:
        for l in linhas:
            msgs = montar_mensagens(l["tarefa"], l["entrada"], None, "v1")
            msgs.append({"role": "assistant", "content": resposta_exemplo(l)})
            f.write(json.dumps({"id": l["id"], "tarefa": l["tarefa"], "messages": msgs}, ensure_ascii=False) + "\n")
    manifesto = {
        "metodo": ct["metodo"], "professor": ct["professor"], "seed": ct["seed"],
        "itens_por_tarefa": n_tarefa, "total": len(linhas),
        "por_tarefa": dict(Counter(l["tarefa"] for l in linhas)),
        "por_ato": dict(Counter(l["fonte"].split("-")[0] for l in linhas)),
        "classes_classificacao": dict(Counter(l["ouro"] for l in linhas if l["tarefa"] == "classificacao_tematica")),
        "pool_artigos": len(pool), "fora_do_pool": dict(descartes_pool), "descartes_qualidade": dict(descartes),
        "prompts": ct["prompts"],
        "energia_geracao_wh": round(energia_wh, 3) if falta else "gerado do cache",
        "minutos": round((time.time() - t0) / 60, 1),
        "observacao": "custo único de preparação; não entra na energia das rodadas",
    }
    (destino / "treino_manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(f"{len(linhas)} itens em {destino.relative_to(RAIZ)}/treino.csv; descartes: {dict(descartes)}")
    print("validação ok: sem fontes de teste/validação, sem entradas idênticas, 8-gramas <= 20%")


if __name__ == "__main__":
    main()
