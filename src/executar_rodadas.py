"""Executa a matriz de rodadas e registra uma linha por rodada em experiments/runs.csv.

Uso (E4 = zero_shot e few_shot, 3 modelos x 4 tarefas x 2 cenários x 3 seeds = 72 rodadas):
    python -m src.executar_rodadas --cenarios zero_shot few_shot

Cada rodada processa todos os itens de teste da tarefa. Saídas item a item vão para
logs/execucao/<run_id>.jsonl e a energia (CodeCarbon) para logs/energia/.
Rodadas com status ok já presentes no runs.csv são puladas (retomável).

Teste de fumaça (--limite-itens N): não grava no runs.csv e manda todos os logs
(energia, execução e servidor) para logs/fumaca/, que fica fora do Git. Assim os
logs oficiais só recebem rodadas completas, medidas na máquina de referência.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import yaml
from codecarbon import OfflineEmissionsTracker
from dotenv import load_dotenv

from src import metricas
from src.inferencia import ServidorLlama, cliente, gerar, montar_mensagens

RAIZ = Path(__file__).resolve().parents[1]
RUNS = RAIZ / "experiments" / "runs.csv"
COLUNAS = [
    "run_id", "timestamp", "protocolo_versao", "config_versao", "prompt_versao", "modelo", "tarefa",
    "cenario", "seed", "repeticao", "n_itens", "n_in_total", "n_out_total", "formato_ok_taxa",
    "schema_ok_taxa", "qualidade", "metrica_qualidade", "latencia_ms_media", "energia_kwh",
    "custo_usd_1k", "agua_l", "hardware", "status", "observacao",
]
HARDWARE = "RTX3060-12GB|Ryzen5-4600G|24GB-RAM|llama.cpp-b12991-cuda13.5"
MSG_RETRY = ("Sua resposta anterior não está no formato pedido. Responda novamente SOMENTE com "
             "o objeto JSON no formato especificado, sem nenhum texto fora dele.")
PROMPT_VERSAO = "v1"


def ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rodadas_feitas() -> set[tuple]:
    if not RUNS.exists() or RUNS.stat().st_size == 0:
        return set()
    return {(r["modelo"], r["tarefa"], r["cenario"], r["seed"]) for r in ler_csv(RUNS) if r["status"] == "ok"}


def gravar_linha(linha: dict) -> None:
    novo = not RUNS.exists() or RUNS.stat().st_size == 0
    with RUNS.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        if novo:
            w.writeheader()
        w.writerow(linha)


def processar_item(cli, tarefa: str, item: dict, exemplos: list[dict], seed: int, ger: dict) -> dict:
    msgs = montar_mensagens(tarefa, item["entrada"], exemplos, PROMPT_VERSAO)
    r = gerar(cli, msgs, seed, ger)
    n_in, n_out, ms, tentativas = r.n_in, r.n_out, r.latencia_ms, 1
    formato_ok, schema_ok, obj = metricas.validar_formato(tarefa, r.texto)
    texto = r.texto
    if tarefa != "resumo_tecnico" and not schema_ok and ger.get("retries_formato", 0) > 0:
        msgs += [{"role": "assistant", "content": r.texto}, {"role": "user", "content": MSG_RETRY}]
        r2 = gerar(cli, msgs, seed, ger)
        n_in, n_out, ms, tentativas = n_in + r2.n_in, n_out + r2.n_out, ms + r2.latencia_ms, 2
        f2, s2, o2 = metricas.validar_formato(tarefa, r2.texto)
        if s2 or (f2 and not formato_ok):
            formato_ok, schema_ok, obj, texto = f2, s2, o2, r2.texto
    ouro_json = json.loads(item["ouro_json"]) if item["ouro_json"] else {}
    q = metricas.qualidade_item(tarefa, obj, schema_ok, item["ouro"], ouro_json)
    return {
        "id": item["id"], "estrato": item["estrato"], "saida": texto, "formato_ok": formato_ok,
        "schema_ok": schema_ok, "tentativas": tentativas, "n_in": n_in, "n_out": n_out,
        "latencia_ms": round(ms, 1), "ouro": item["ouro"], **q,
    }


def executar_rodada(cli, modelo: str, tarefa: str, cenario: str, seed: int, rep: int,
                    itens: list[dict], exemplos: list[dict], cfg: dict, dir_logs: Path) -> dict:
    ts = datetime.now(timezone.utc)
    run_id = f"{ts:%Y%m%dT%H%M%S}-{modelo.split('-instruct')[0]}-{tarefa}-{cenario}-s{seed}"
    dir_energia = dir_logs / "energia"
    dir_energia.mkdir(parents=True, exist_ok=True)
    tracker = OfflineEmissionsTracker(
        country_iso_code=cfg["eficiencia"]["energia"]["pais"], project_name=run_id,
        output_dir=str(dir_energia), output_file="energia_rodadas.csv", log_level="error",
        tracking_mode="machine", measure_power_secs=1,
    )
    tracker.start()
    try:
        resultados = [processar_item(cli, tarefa, it, exemplos, seed, cfg["geracao"]) for it in itens]
    finally:
        tracker.stop()
    energia = float(tracker.final_emissions_data.energy_consumed)

    log = dir_logs / "execucao" / f"{run_id}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as f:
        for r in resultados:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    if tarefa == "classificacao_tematica":
        q = metricas.macro_f1([r["ouro"] for r in resultados], [r["predito"] for r in resultados])
    else:
        q = mean(r["q"] for r in resultados)
    ef = cfg["eficiencia"]
    n = len(resultados)
    custo_brl_1k = energia / n * 1000 * ef["custo"]["tarifa_eletrica_brl_kwh"]["valor"]
    retries = sum(r["tentativas"] > 1 for r in resultados)
    return {
        "run_id": run_id, "timestamp": ts.isoformat(timespec="seconds"),
        "protocolo_versao": cfg["projeto"]["protocolo_versao"], "config_versao": cfg["projeto"]["versao"],
        "prompt_versao": f"{tarefa}_{PROMPT_VERSAO}", "modelo": modelo, "tarefa": tarefa,
        "cenario": cenario, "seed": seed, "repeticao": rep, "n_itens": n,
        "n_in_total": sum(r["n_in"] for r in resultados), "n_out_total": sum(r["n_out"] for r in resultados),
        "formato_ok_taxa": round(mean(r["formato_ok"] for r in resultados), 4),
        "schema_ok_taxa": round(mean(r["schema_ok"] for r in resultados), 4),
        "qualidade": round(q, 4), "metrica_qualidade": metricas.METRICA_POR_TAREFA[tarefa],
        "latencia_ms_media": round(mean(r["latencia_ms"] for r in resultados), 1),
        "energia_kwh": f"{energia:.6f}",
        "custo_usd_1k": round(custo_brl_1k / ef["custo"]["cotacao_usd_brl"]["valor"], 6),
        "agua_l": f"{energia * ef['agua']['pue'] * ef['agua']['wue_fonte_l_kwh']['valor']:.6f}",
        "hardware": HARDWARE, "status": "ok", "observacao": f"retries={retries}",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cenarios", nargs="+", default=["zero_shot", "few_shot"])
    ap.add_argument("--modelos", nargs="*", help="ids de configs/modelos.yaml (padrão: todos)")
    ap.add_argument("--tarefas", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int)
    ap.add_argument("--limite-itens", type=int,
                    help="só para teste de fumaça: não grava runs.csv e manda os logs para logs/fumaca/")
    args = ap.parse_args()

    load_dotenv(RAIZ / ".env")
    logging.getLogger("codecarbon").setLevel(logging.ERROR)
    cfg = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
    cfg_mod = yaml.safe_load((RAIZ / "configs" / "modelos.yaml").read_text(encoding="utf-8"))
    teste = ler_csv(RAIZ / "dados" / "splits" / "teste.csv")
    val = {r["id"]: r for r in ler_csv(RAIZ / "dados" / "splits" / "validacao.csv")}
    seeds = args.seeds or cfg["reprodutibilidade"]["seeds"]
    tarefas = args.tarefas or [t["id"] for t in cfg["tarefas"]]
    modelos = [m for m in cfg_mod["modelos"] if not args.modelos or m["id"] in args.modelos]
    feitas = rodadas_feitas()
    dir_logs = RAIZ / "logs" / "fumaca" if args.limite_itens else RAIZ / "logs"
    if args.limite_itens:
        print(f"teste de fumaça: nada vai para o runs.csv; logs em {dir_logs.relative_to(RAIZ)}/")

    for m in modelos:
        pendentes = [(t, c, s) for t in tarefas for c in args.cenarios for s in seeds
                     if args.limite_itens or (m["id"], t, c, str(s)) not in feitas]
        if not pendentes:
            print(f"[{m['id']}] nada pendente")
            continue
        caminho = str(Path(os.environ["LABIA_DIR_MODELOS"]) / m["arquivo"])
        log_srv = dir_logs / "execucao" / f"servidor-{m['id']}.log"
        with ServidorLlama(os.environ["LABIA_DIR_LLAMA"], caminho, cfg_mod["llama_cpp"], log_srv):
            cli = cliente()
            for tarefa, cenario, seed in pendentes:
                itens = [r for r in teste if r["tarefa"] == tarefa][: args.limite_itens]
                ids_ex = cfg["cenarios"]["few_shot"]["exemplos"][tarefa] if cenario == "few_shot" else []
                exemplos = [val[i] for i in ids_ex]
                rep = seeds.index(seed) + 1 if seed in seeds else 0
                linha = executar_rodada(cli, m["id"], tarefa, cenario, seed, rep, itens, exemplos, cfg,
                                        dir_logs)
                print(f"[{m['id']}] {tarefa:24s} {cenario:9s} seed={seed} Q={linha['qualidade']:.3f} "
                      f"fmt={linha['formato_ok_taxa']:.2f} lat={linha['latencia_ms_media']:.0f}ms "
                      f"E={float(linha['energia_kwh']) * 1000:.2f}Wh", flush=True)
                if not args.limite_itens:
                    gravar_linha(linha)


if __name__ == "__main__":
    main()
